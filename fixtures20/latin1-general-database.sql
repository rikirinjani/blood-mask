CREATE DATABASE IF NOT EXISTS `synthetic` DEFAULT CHARACTER SET latin1 COLLATE latin1_general_ci;
USE `synthetic`;
CREATE TABLE `t` (`c` varchar(50)) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('x');
