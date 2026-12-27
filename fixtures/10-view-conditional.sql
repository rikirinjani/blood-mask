CREATE TABLE `accounts` (`id` int, `status` varchar(20));
INSERT INTO `accounts` VALUES (1,'active'),(2,'closed');
DROP TABLE IF EXISTS `active_accounts`;
/*!50001 DROP VIEW IF EXISTS `active_accounts`*/;
CREATE TABLE `active_accounts` (`id` int);
DROP TABLE IF EXISTS `active_accounts`;
/*!50013 DEFINER=`synthetic`@`localhost` SQL SECURITY DEFINER */
/*!50001 CREATE ALGORITHM=UNDEFINED DEFINER=`synthetic`@`localhost` SQL SECURITY DEFINER VIEW `active_accounts` AS SELECT `id` FROM `accounts` WHERE `status` = 'active' */;
