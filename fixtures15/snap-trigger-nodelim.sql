USE `shop`;
CREATE TABLE `g` (`id` int);
/*!50003 CREATE*/ /*!50017 DEFINER=`root`@`localhost`*/ /*!50003 TRIGGER `trg` AFTER UPDATE ON `g` FOR EACH ROW SET @x = NEW.id */;
INSERT INTO `g` VALUES (1);
