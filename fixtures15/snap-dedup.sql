USE `shop`;
CREATE TABLE `g` (`id` int);
CREATE VIEW `v` AS SELECT `id` FROM `g`;
/*!50001 CREATE ALGORITHM=UNDEFINED DEFINER=`root`@`localhost` SQL SECURITY DEFINER VIEW `v` AS select `g`.`id` AS `id` from `g` */;
CREATE TRIGGER `v` BEFORE DELETE ON `g` FOR EACH ROW SET @x = OLD.id;
/*!50001 CREATE OR REPLACE VIEW `other`.`w` AS SELECT 1 AS `id` */;
